module engine_b083be (
    input clk,
    input clr,
    input bit_in,
    output reg match
);
  reg [2:0] h;
  reg [1:0] cnt;
  wire m = (cnt == 2'd3) && ({h, bit_in} == 4'b0011);
  always @(posedge clk) begin
    if (clr) begin h <= 3'd0; cnt <= 2'd0; match <= 1'b0; end
    else begin
      match <= m;
      if (m) begin h <= 3'd0; cnt <= 2'd0; end
      else begin
        h <= {h[1:0], bit_in};
        if (cnt != 2'd3) cnt <= cnt + 1'b1;
      end
    end
  end
endmodule

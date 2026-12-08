module logic_b8b2af (
    input clk,
    input clr,
    input bit_in,
    output reg match
);
  reg [3:0] h;
  reg [2:0] cnt;
  wire m = (cnt == 3'd4) && ({h, bit_in} == 5'b11111);
  always @(posedge clk) begin
    if (clr) begin h <= 4'd0; cnt <= 3'd0; match <= 1'b0; end
    else begin
      match <= m;
      if (m) begin h <= 4'd0; cnt <= 3'd0; end
      else begin
        h <= {h[2:0], bit_in};
        if (cnt != 3'd4) cnt <= cnt + 1'b1;
      end
    end
  end
endmodule

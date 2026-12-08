module stage_fc5d35 (
    input clk,
    input clr_n,
    input bit_in,
    output reg match
);
  reg [1:0] h;
  reg [1:0] cnt;
  wire m = (cnt == 2'd2) && ({h, bit_in} == 3'b000);
  always @(posedge clk) begin
    if (!clr_n) begin h <= 2'd0; cnt <= 2'd0; match <= 1'b0; end
    else begin
      match <= m;
      if (m) begin h <= 2'd0; cnt <= 2'd0; end
      else begin
        h <= {h[0:0], bit_in};
        if (cnt != 2'd2) cnt <= cnt + 1'b1;
      end
    end
  end
endmodule

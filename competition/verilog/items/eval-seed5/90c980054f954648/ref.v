module stage_5b6e37 (
    input clk,
    input clr,
    input bit_in,
    output reg match
);
  reg [5:0] h;
  reg [2:0] cnt;
  wire m = (cnt == 3'd6) && ({h, bit_in} == 7'b1001110);
  always @(posedge clk) begin
    if (clr) begin h <= 6'd0; cnt <= 3'd0; match <= 1'b0; end
    else begin
      match <= m;
      begin
        h <= {h[4:0], bit_in};
        if (cnt != 3'd6) cnt <= cnt + 1'b1;
      end
    end
  end
endmodule

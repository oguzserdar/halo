module logic_fd38ae (
    input clk,
    input clr,
    input bit_in,
    output reg match
);
  reg [4:0] h;
  reg [2:0] cnt;
  wire m = (cnt == 3'd5) && ({h, bit_in} == 6'b010100);
  always @(posedge clk) begin
    if (clr) begin h <= 5'd0; cnt <= 3'd0; match <= 1'b0; end
    else begin
      match <= m;
      if (m) begin h <= 5'd0; cnt <= 3'd0; end
      else begin
        h <= {h[3:0], bit_in};
        if (cnt != 3'd5) cnt <= cnt + 1'b1;
      end
    end
  end
endmodule

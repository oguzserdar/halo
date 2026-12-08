module cell_5a2808 (
    input clk,
    input rst_n,
    input en,
    output reg [5:0] q
);
  always @(posedge clk) begin
    if (!rst_n) q <= 6'd46;
    else if (en) q <= {q[0], q[5:1]} ^ ({6{q[0]}} & 6'b010011);
  end
endmodule
